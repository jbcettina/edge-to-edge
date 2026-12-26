require 'json'

RSpec.describe 'Edge to Edge' do
  let(:works) { JSON.parse(File.read(File.join(__dir__, 'feed.json')))['works'] }
  let(:feed) { { 'base' => 'https://jbcettina.github.io/edge-to-edge/', 'works' => works.select { |w| w['title'].start_with?('Under the Wave', 'Two Cows', 'Vase of Flowers') } } }
  let(:mocks) { { 'https://jbcettina.github.io/edge-to-edge/feed.json' => { json: feed } } }

  %w[og_plus v2].each do |device|
    [nil, :portrait].each do |orientation|
      it "fills the screen on #{device} #{orientation}" do
        screen = trmnl.render(device:, orientation:, mocks:)
        box = screen.box('img')
        expect([box.left, box.top]).to all(be <= 1)
        expect(screen).to have_no_css('.title_bar')
        expect(screen).to have_no_overflow
        expect(screen).to fit_image_size_limit
      end
    end
  end

  it 'shows a caption when asked' do
    screen = trmnl.render(device: 'v2', custom_fields: { caption: true, fit: 'whole' }, mocks:)
    expect(screen).to have_css('.title_bar')
  end

  it 'says so when nothing matches' do
    expect(trmnl.render(device: 'og_plus', custom_fields: { search: 'submarine' }, mocks:)).to have_text('Nothing matched')
  end

  # The ten biggest files, which come closest to the X's limit.
  it 'keeps the most detailed pictures under the limit' do
    art = File.join(__dir__, '..', '_art')
    biggest = works.select { |w| w['orientation'] == 'landscape' }.max_by(10) { |w| File.size("#{art}/#{w['id']}-x.jpg") }
    biggest.each do |work|
      one = { 'https://jbcettina.github.io/edge-to-edge/feed.json' => { json: feed.merge('works' => [work]) } }
      expect(trmnl.render(device: 'v2', mocks: one)).to fit_image_size_limit
    end
  end

  %w[half_horizontal half_vertical quadrant].each do |view|
    it("draws #{view}") { expect(trmnl.render(view:, device: 'og_plus', mocks:)).to have_css('img') }
  end
end
